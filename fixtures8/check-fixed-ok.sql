USE `synthetic`;
CREATE TABLE `t` (`born` date, `hired` date, CHECK (`hired` >= `born`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('1990-01-01','2020-01-01');
