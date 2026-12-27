USE `synthetic`;
CREATE TABLE `t` (`id` int, `phone` varchar(50) COLLATE utf8mb4_general_ci, CONSTRAINT `c1` CHECK (`phone` REGEXP '^08[0-9]+$')) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'08123456789');
