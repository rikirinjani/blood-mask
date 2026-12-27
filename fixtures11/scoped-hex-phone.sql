USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(50) COLLATE utf8mb4_general_ci, `born` date, `phone` bigint, `note` varchar(200), `city` varchar(50)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'Alice Example','1990-05-17',81234567890,X'63616c6c203831323334353637383930','Rosemont');
